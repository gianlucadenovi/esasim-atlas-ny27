import sys,json; sys.path.insert(0,'lib')
import numpy as np, atlas_body as B
z=np.load('/tmp/load.npz'); R=z['R']; done=z['done']; secs=z['secs']; N=list(z['names']); M=json.load(open('/tmp/marks.json')); print('done',done.sum(),R.shape, 'T',secs.max())
mot=[B.motor(n) for n in N]; peak=np.array([m[2] for m in mot]); c=np.array([(m[4]-m[3])/m[2] for m in mot]); wk=np.array([m[3] for m in mot]); wn=np.array([m[4] for m in mot])
T=int(round(secs[done].mean()*50)); X=R[:T][:,done]   # t, robots, field, joint
mech=X[:,:,2]; neg=X[:,:,3]; cop=X[:,:,1]*c
P1=mech.sum(-1); Pc=cop.sum(-1); print('T',T,'mech W %.0f copper %.0f total %.0f brake %.0f'%(P1.mean(),Pc.mean(),(P1+Pc).mean(),neg.sum(-1).mean()))
tot=P1+Pc; e=tot.mean(0)*T*.02; print('energy kJ per robot mean %.1f sd %.2f min %.1f max %.1f Wh %.1f'%(e.mean()/1e3,e.std()/1e3,e.min()/1e3,e.max()/1e3,e.mean()/3600)); print('P 1 s average max',[round(float(v)) for v in np.percentile(np.apply_along_axis(lambda v:np.convolve(v,np.ones(50)/50,'valid'),0,tot[:,:8]),[50,95,100])],'peak 20ms',tot.max(),np.percentile(tot,99))
G={'Knees':'knee','Hips':'hip','Waist':'waist','Shoulders':'shoulder','Elbows':'elbow','Wheels':'wheel','Neck, wrists':('neck','wrist')}
print('group  peakNm rms p99 max | rms/peak max/peak | %time>90%peak | maxspeed/noload | mech cop W share')
for g,k in G.items():
    J=[i for i,n in enumerate(N) if any(q in n for q in ((k,) if isinstance(k,str) else k))]
    x=X[:,:,:,J]; rms=np.sqrt(x[:,:,1].mean((0,1))); mx=x[:,:,4].max((0,1)); p99=np.percentile(x[:,:,4],99); sat=(x[:,:,4]>.9*peak[J]).mean()*100; W=(mech[:,:,J].sum(-1)).mean(),(cop[:,:,J].sum(-1)).mean()
    print('%-13s %4.0f rms(worst joint) %5.1f p99 %5.1f max %5.1f | %.2f %.2f | %.3f%% | spd %.1f/%.0f | %.1f %.1f  %.0f%%'%(g,peak[J][0],rms.max(),p99,mx.max(),(rms/peak[J]).max(),(mx/peak[J]).max(),sat,x[:,:,5].max(),wn[J][0],*W,100*sum(W)/tot.mean()), [N[J[q]] for q in rms.argsort()[::-1][:2]])
r=z['root']; v=np.linalg.norm(np.diff(r[:,:2],axis=0),axis=1); print('distance robot0',v[:T].sum(),'done0',done[0])
D={}
for m in M:
    i,j=int(m['at']*50),min(T,int((m['at']+m['beats']*.6)*50)); D.setdefault(m['title'],[]).append((j-i,tot[i:j].mean(),mech[i:j].sum(-1).mean(),X[i:j,:,4][:,:,[N.index('l_knee'),N.index('r_knee')]].max()/360))
for k,l in sorted(D.items(),key=lambda q:-np.average([a[1] for a in q[1]],weights=[a[0] for a in q[1]])): w=[a[0] for a in l]; print('%-20s %5.1f s  %4.0f W mech %4.0f  knee max %.2f'%(k,sum(w)*.02,np.average([a[1] for a in l],weights=w),np.average([a[2] for a in l],weights=w),max(a[3] for a in l)))
# hardest instants
kn=X[:,:,4][:,:,[N.index('l_knee'),N.index('r_knee')]].max(-1).mean(-1); t=kn.argsort()[::-1][:1500]; print('knee peaks at',sorted({round(float(q)*.02) for q in t[:300]}))
f=~done; print('falls',np.sort(secs[f]))
i0=int(159*50);i1=int(160.2*50); print('near fall: tau knees',X[i0:i1,:,4][:,:,[N.index('l_knee'),N.index('r_knee')]].max((0,1)),'faller',R[i0:i1][:,f][:,:,4][:,:,[N.index('l_knee'),N.index('r_knee')]].max((0,1)))
np.save('/tmp/ptot.npy',tot.mean(1)); np.save('/tmp/pmech.npy',P1.mean(1))

# ── were the falls a matter of weak motors? ──
import numpy as np
from scipy.stats import mannwhitneyu as mw, fisher_exact
z=np.load('/tmp/load.npz');R=z['R'];s=z['secs'];N=list(z['names']);f=(s>159.9)&(s<160.7);ok=s>161
for nm in ('knee','hip_pitch'):
    J=[N.index('l_'+nm),N.index('r_'+nm)]
    lim=R[:7900,:,4][:,:,J].max(0)   # each motor's own strength, seen as the most it ever gave before the step
    a,b=lim.min(1)[f],lim.min(1)[ok]; print(nm,'weakest side strength fallers %.0f others %.0f p %.3f'%(a.mean(),b.mean(),mw(a,b).pvalue))
    for t0,t1 in ((157.6,158.6),(158.6,159.2),(159.2,159.8)):
        x=(R[int(t0*50):int(t1*50),:,4][:,:,J]>.97*lim[None]).mean((0,2)); print('  saturated %.1f-%.1f fallers %.1f%% others %.1f%% p %.3f'%(t0,t1,100*x[f].mean(),100*x[ok].mean(),mw(x[f],x[ok]).pvalue))
X=R[:,:,4][:,:,[N.index(k) for k in ('l_knee','r_knee')]]
