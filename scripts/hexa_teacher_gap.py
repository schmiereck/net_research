"""o2m_p1_s3 drives, the teacher looks on: how far apart are the costs of the actions, how much does the net's own action cost?"""
import sys,pickle; sys.path.insert(0,"C:/Users/thomas/Projekte/HexaPush")
from multiprocessing import get_context
import numpy as np
NR="C:/Users/thomas/Projekte/NetResearch"
def work(j):
    seed,kind=j
    from sim.avoid_teacher import AvoidTeacher
    from sim.percept_noise import PerceptNoise
    from sim.rl_push_env_v2 import RLPushEnvV2
    from robot.planner.rl_push import load_rl_checkpoint
    net=load_rl_checkpoint("C:/Users/thomas/OneDrive/Dokumente/#Projekte/NetResearch/data/hexapush/rl/o2m_p1_s3.npz")[0]
    class D:
        obs_dim=46
        def act_greedy(s,o,mask=None):
            m=mask
            a=net.act_greedy(o,m); st=s.env.stack
            q=T.asked(st); R.append((a,q,T.costs(st,m) if q else None,st.order.action)); return a
    T,R,d=AvoidTeacher(),[],D(); env=RLPushEnvV2(PerceptNoise(NR+"/results/obsv2_noise_v2b.json"),net=d,tasks={kind:1.}); d.env=env
    try: i=env.rollout(seed=seed); return seed,kind,R,i["reason"]
    finally: env.close()
if __name__=="__main__":
    jobs=[(956_000_000+i,"avoid") for i in range(18)]+[(956_100_000+i,k) for k in("goal","rail","point","grab") for i in range(4)]
    with get_context("spawn").Pool(3) as p: O=p.map(work,jobs,chunksize=1)
    pickle.dump(O,open(sys.argv[1],"wb"))
    for name,ks in(("avoid",("avoid",)),("others",("goal","rail","point","grab"))):
        A=[r for o in O if o[1] in ks for r in o[2]]; Q=[r for r in A if r[1] and np.isfinite(r[2]).sum()>1]
        print(name,"steps",len(A),"asked",sum(r[1] for r in A),"usable",len(Q))
        if not Q: continue
        C=np.stack([r[2] for r in Q]); ex=C-C.min(1,keepdims=True); act=np.array([r[0] for r in Q]); e=np.array([x[a] for x,a in zip(ex,act)]); srt=np.sort(ex,1)
        print("  second best minus best, quartiles",np.percentile(srt[:,1],[25,50,75]).round(2),"| worst finite, median",round(float(np.median([x[np.isfinite(x)].max() for x in ex])),2))
        print("  net action = teacher %.0f %%"%(100*(e==0).mean()),"| excess of the net's action: median %.2f, >1.5: %.1f %%, >5: %.1f %%, not possible for the teacher: %d"%(np.median(e),100*(e>1.5).mean(),100*(e>5).mean(),np.isinf(e).sum()))
        for t in(3,1,.5,.3):
            p=np.exp(-ex/t); p/=p.sum(1,keepdims=True); print("  T",t,"share of the best action %.2f"%p.max(1).mean(),"| mean excess cost if drawn from it %.2f"%np.nansum(np.where(p>0,p*np.where(np.isfinite(ex),ex,0),0),1).mean())
        f=np.where(np.isfinite(e),e,10); w=1+np.minimum(f,10); big=f>1.5; print("  share of steps with excess >1.5 in the weights: equal %.0f %%, 1+min(excess,10) %.0f %%"%(100*big.mean(),100*w[big].sum()/w.sum()))
