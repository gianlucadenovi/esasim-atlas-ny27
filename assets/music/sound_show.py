"""the soundtrack of the show: solo percussion in the warehouse, a section of another character for every dance, silence and heartbeat before midnight, a finale that keeps growing"""
import sys,numpy as np,subprocess
import sound_mix as X
from sound_mix import *
def roll(beats,up=True):
    """a snare roll that gets closer and louder"""
    n=int((beats*B+.4)*SR); o=np.zeros((n,2)); q=0
    while q<beats-1e-6:
        m=int(.16*SR); k=q/beats; h=hp(st(noise(m),.003),900)*np.exp(-np.arange(m)/SR/.045)[:,None]+st(np.sin(2*np.pi*(190+60*k)*np.arange(m)/SR)*np.exp(-np.arange(m)/SR/.05))*.7; i=int(q*B*SR); o[i:i+m]+=h[:n-i]*(.18+.5*k**1.5); q+=.5 if k<.35 else .25 if k<.75 else .125
    return o
def cymbal(s=2.6): n=int(s*SR); return hp(st(noise(n),.009),4200)*env(n,.002,s/4)[:,None]
def reverse(s): return cymbal(s)[::-1]*1.0
def tom(f): n=int(.6*SR);t=np.arange(n)/SR; return st(np.tanh(2.2*np.sin(2*np.pi*np.cumsum(f*(1+.7*np.exp(-t*24)))/SR)*np.exp(-t/.14)))+lp(st(noise(n)),2500)*env(n,.001,.02)[:,None]*.3
#        at beat, take, first bar, bars, level
PLAN=[(0,'d103',0,12,.80),(24,'d102',4,6,.36),(48,'m200',0,6,1.28),(72,'m202',8,4,1.34),(88,'m201',6,4,1.28),(104,'m200',16,2,1.28),(112,'m204',6,2,1.28),(120,'m203',8,2,1.34),(128,'m203',16,1,1.0),(132,'m202',0,3,.8),(144,'f302',4,16,1.25),(208,'f302',20,1,1.25)]
def main(out,find,vol=1.0,wav='show.wav'):
    G={}
    for k in {p[1] for p in PLAN}:
        a=X.analyse(find(k)); g=X.grid(a); G[k]=g/np.sqrt((g[int(9.6*SR):int(28*SR)]**2).mean())*.17
    M=Mix(); mus=np.zeros((len(M.y),2)); f=int(.010*SR)
    for at,k,b0,n,g in PLAN:
        x=G[k][int(b0*2.4*SR):int((b0+n)*2.4*SR)].copy()*g; r=np.linspace(0,1,f)[:,None]; x[:f]*=r; x[-f:]*=r[::-1]; i=int(at*B*SR); x=x[:len(mus)-i]; mus[i:i+len(x)]+=x
    t=np.arange(len(mus))/SR/B
    lf=np.interp(t,[0,4,16,32,44,47.4,47.5,131.9,132,143.4,143.5,300],[900,1200,3500,9000,16000,20000,20000,20000,420,3500,20000,20000]); y=sweep(mus,lf)
    g=np.interp(t,[0,.5,16,44,47.0,47.5,47.52,47.98,48,71.45,71.5,71.98,72,103.45,103.5,103.98,104,131.98,132,143.4,143.5,143.98,144,300],[.0,.7,.85,1.05,1.1,1.0,0,0,1,1,0,0,1,1,.0,.0,1,1,.75,.95,0,0,1.08,1.08]); y*=g[:,None]; M.y+=y
    beat=lambda b:b*B
    n=int(beat(48)*SR); tt=np.arange(n)/SR; M.add(st((np.sin(2*np.pi*60*tt)+.6*np.sin(2*np.pi*120*tt))*.010*np.interp(tt,[0,1,beat(44),beat(48)],[0,1,1,.6]))+lp(st(noise(n),.02),240)*.06,0)
    v=([0,1.2,2.8,4.1,6.6,7.9,9.1,10.3,10.8,14.1,14.9,16.2,18.6,19.9,21.2,22],[0,.1,1.4,2,2.1,2,1.2,.5,0,0,.5,1.5,1.9,1.8,1,0]); M.add(whirr(0,22.5,v),0,.8)
    # toms answer the drums, more and more
    for b,fr in ((14.5,95),(15,82),(15.5,70),(30.5,110),(30.75,110),(31,95),(31.5,70),(38.5,120),(38.75,105),(39,92),(39.25,80),(39.5,68),(39.75,58)): M.add(tom(fr),beat(b),.42)
    M.add(roll(3.5),beat(44),.75); M.add(riser(beat(8)),beat(39.5),.8); M.add(boom(3.2,120,28),beat(48),.95); M.add(crash(),beat(48),1.1)
    for b,k in ((72,2),(88,1),(104,2),(120,1)): M.add(roll(k),beat(b-k-(.5 if b in (72,104) else 0)),.45); M.add(reverse(beat(2)),beat(b-2)-.0,.10); M.add(cymbal(),beat(b),.17); M.add(boom(1.6,105,34),beat(b),.62)
    c=int(.05*SR); M.add(st(np.sin(2*np.pi*210*np.arange(c)/SR)*np.hanning(c)),beat(132)-.01,.6); M.add(boom(2.0,75,36),beat(132),.8)
    for i,fq in enumerate((660,660,660,660,880)): M.add(tick(fq),beat(134+2*i),.5); M.add(lp(boom(.5,62,44),260),beat(134+2*i),.7); M.add(lp(boom(.4,58,42),220),beat(134.5+2*i),.4)
    M.add(roll(5.5),beat(138),.7); M.add(riser(beat(9.5)),beat(134),.85); M.add(boom(3.4,130,27),beat(144),1.05); M.add(cymbal(4),beat(144),.3)
    for i in range(9): M.add(firework(1.0),beat(144)+.35+i*.13,.34)
    q=beat(144)+1.6
    while q<beat(214): M.add(firework(.4+.6*rng.random()),q,.09+.08*rng.random()); q+=.45+.7*rng.random()
    for b in (160,176,192): M.add(roll(1),beat(b-1),.4); M.add(cymbal(3.2),beat(b),.22); M.add(boom(1.8,110,32),beat(b),.6)
    M.add(roll(3.5),beat(204),.55); M.add(boom(3.6,120,27),beat(208),1.1); M.add(cymbal(5),beat(208),.35)
    # the thank you: only the echo of the finale and the heartbeat of the drums
    e=G['f302'][int(4*2.4*SR):int(8*2.4*SR)]; e=sweep(e,np.full(len(e),420.))*np.interp(np.arange(len(e))/SR,[0,1.5,7,9.6],[0,1,.8,0])[:,None]; M.add(e,beat(210),.8)
    y=M.y[:int(TOT*SR)]; y*=np.interp(np.arange(len(y))/SR,[0,TOT-2.5,TOT],[1,1,0])[:,None]; y=np.tanh(y*vol*1.35)/1.02
    from scipy.io import wavfile; wavfile.write(wav,SR,y.astype(np.float32)); subprocess.run([FF,'-v','error','-y','-i',wav,'-af','loudnorm=I=-11:TP=-1:LRA=14','-ar','44100','-b:a','192k',out]); return y
