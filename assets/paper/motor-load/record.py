# Records and analyses the load of every motor over the whole show (64 robots, seed 2027). Paths are those of the workspace where it ran.
import sys; sys.path.insert(0,'/home/claude/n/lib')
import numpy as np, rl_sim, time
REC=[]
C=rl_sim.CpuSim; step0=C.step
def work(self,part):
    mj,m,np_=self.mj,self.m,np; dv=self._dnp; law=rl_sim.law
    for i in part:
        d=self.datas[i]; d.ctrl[:]=self.ctrl_np[i]
        for b,f in self.forces.items(): d.xfrc_applied[b,:3]=f[i]
        x=self._x[i]
        for k in range(self.n_sub):
            w0=d.qvel[self._va].copy()
            d.ctrl[:]=law(np,d.qpos[self._qa],d.qvel[self._va],dv["target"][i],dv["prev"][i],k<dv["delay"][i],dv["kp"][i],dv["kd"][i],dv["peak"][i],dv["wk"],dv["w0"],dv["kd0"],dv["motor"])
            mj.mj_step(m,d)
            t=d.actuator_force; w=.5*(w0+d.qvel[self._va]); P=t*w
            x[0]+=np.abs(t); x[1]+=t*t; x[2]+=np.maximum(P,0); x[3]+=np.minimum(P,0); x[4]=np.maximum(x[4],np.abs(t)); x[5]=np.maximum(x[5],np.abs(w))
        x[:4]/=self.n_sub; self._copy(i,d)
def step(self):
    self._x=np.zeros((self.n,6,self.m.nu)); step0(self); REC.append(self._x[:,:,:].astype(np.float32))
C._work=work; C.step=step
sys.argv=['showtest.py','upl2/show/atlas_dance.pt',sys.argv[1]]
t0=time.time()
# ── the whole-show test itself ──
import sys,glob,os,json,gzip; sys.path.insert(0,'/home/claude/n/lib')
import torch,numpy as np,atlas_tests as X,atlas_dance as D,atlas_body as B
from scipy import signal as S
P=sys.argv[1] if len(sys.argv)>1 else max(glob.glob('/tmp/claude-tool-results/*/mcp-EsaSim-blob-*.bin'),key=os.path.getmtime)
st=torch.load(P,map_location='cpu',weights_only=False); print({k:st[k] for k in('updates','minutes','best_in_training')})
F=['/home/claude/n/a/atlas_wheels_477440330.xml']+glob.glob('/home/claude/n/up/motions/*.json')
task=D.task(F); n=int(sys.argv[2]) if len(sys.argv)>2 else 6
w=X.World(F,task,n,0,2027,'cpu',print,ncon=24,njmax=110); pi=X.Policy(st['best'],w.dev); s0=task.moves[0][1].p[0]
task.whole=torch.full((n,),task.ref.start[0]); task.spot=torch.tensor([[float(s0[0]),float(s0[1]),0.]]*n)
r=X.perform(w,pi,task.ref.len[0]+5,lambda *a:None,film=[0],ghosts=[0],seed=2027,every=1)
print('up to the end',r['done'].tolist(),[round(float(x),1) for x in r['secs']],'hand cm',r['hand'].tolist())
a=np.array(r['films'][0]); g=np.array(r['ghosts'][0]); m=min(len(a),len(g)); a,g=a[:m],g[:m]
hp=lambda v:S.sosfiltfilt(S.butter(3,7,'high',fs=50,output='sos'),v,axis=0)
J=[7+i for i,n in enumerate(D.ALL[:20]) if 'wheel' not in n]
for mk in task.marks:
    i,j=int(mk['at']*50),int((mk['at']+mk['beats']*.6)*50)
    if j>m: break
    q=a[i:j]; h=g[i:j]; print('%-16s %5.1f place %4.1f cm  joints %4.1f deg  tremble %.2f (asked %.2f) deg  speed %.1f'%(mk['title'],mk['at'],100*np.linalg.norm(q[:,:2]-h[:,:2],axis=1).mean(),np.degrees(abs(q[:,J]-h[:,J]).mean()),np.degrees(hp(q[:,J]).std(0).mean()),np.degrees(hp(h[:,J]).std(0).mean()),np.linalg.norm(np.diff(q[:,:2],axis=0),axis=1).max()*50), 'top z %.2f / %.2f'%(q[:,2].max(),h[:,2].max()))
np.save('/tmp/film.npy',a); np.save('/tmp/ghost.npy',g)

R=np.stack(REC); print('rec',R.shape,time.time()-t0)
np.savez('/tmp/load.npz',R=R,done=r['done'].numpy(),secs=r['secs'].numpy(),names=np.array(D.ALL),root=np.array(r['films'][0]))
json.dump(task.marks,open('/tmp/marks.json','w')); print('mass',w.m.body_mass.sum(), [w.m.actuator(i).name for i in range(w.m.nu)][:26])
