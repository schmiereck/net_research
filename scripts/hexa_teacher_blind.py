"""Same drives. Blind = the same teacher without the mark. What does its action cost the teacher that sees the mark?"""
import sys,pickle; sys.path.insert(0,"C:/Users/thomas/Projekte/HexaPush")
from multiprocessing import get_context
from dataclasses import replace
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
            a=net.act_greedy(o,mask); st=s.env.stack; q=T.asked(st); c=b=None
            if q:
                c=T.costs(st,mask); keep=st.order
                if blind.get("of") is not keep: blind.update(of=keep,order=replace(keep,avoid=()))
                try: st.order=blind["order"]; b=B.costs(st,mask)
                finally: st.order=keep
            known=st.order is not None and any(bool(st._now[0].can_known[k]) for k in st.order.avoid)
            R.append((a,q,c,b,known,st.order.action)); return a
    T,B,R,d,blind=AvoidTeacher(),AvoidTeacher(),[],D(),{}; env=RLPushEnvV2(PerceptNoise(NR+"/results/obsv2_noise_v2b.json"),net=d,tasks={kind:1.}); d.env=env
    try: i=env.rollout(seed=seed); return seed,kind,R,i["reason"]
    finally: env.close()
if __name__=="__main__":
    with get_context("spawn").Pool(3) as p: O=p.map(work,[(956_000_000+i,"avoid") for i in range(18)],chunksize=1)
    pickle.dump(O,open(sys.argv[1],"wb"))
    old=pickle.load(open(sys.argv[2],"rb")); print("same drives as before:",[ [r[0] for r in o[2]] for o in O]==[[r[0] for r in o[2]] for o in old if o[1]=="avoid"])
    A=[r for o in O for r in o[2]]; Q=[r for r in A if r[1] and np.isfinite(r[2]).sum()>1 and np.isfinite(r[3]).any()]
    C=np.stack([r[2] for r in Q]); ex=C-C.min(1,keepdims=True); i=np.arange(len(Q)); act=np.array([r[0] for r in Q])
    bl=ex[i,[int(np.argmin(r[3])) for r in Q]]; e=np.minimum(ex[i,act],10); m=bl>1.5
    print("steps",len(A),"marked can known",sum(r[4] for r in A),"asked",len(Q),"| mark matters (blind action > 1.5 dearer):",m.sum(),"= %.1f %% of asked, %.1f %% of known"%(100*m.mean(),100*m.sum()/sum(r[4] for r in A)))
    print("net action > 1.5 dearer: %.0f %% where the mark matters, %.0f %% where not"%(100*(e[m]>1.5).mean(),100*(e[~m]>1.5).mean()))
    print("share of the weight on steps where the mark matters: equal %.0f %% | 1+min(net excess,10) %.0f %% | 1+min(blind excess,10) %.0f %%"%(100*m.mean(),100*(1+e)[m].sum()/(1+e).sum(),100*(1+np.minimum(bl,10))[m].sum()/(1+np.minimum(bl,10)).sum()))
    w=1/m.mean()
    for f in(5,8,12): print("  factor",f,"on these steps -> %.0f %%"%(100*f*m.sum()/(f*m.sum()+(~m).sum())))
