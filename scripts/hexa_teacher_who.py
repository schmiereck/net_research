"""Who should answer? 80 new practice avoid tasks (seed 957), the same for all. solved = DONE, at the target, marked can <= 5 cm.
 near    = AvoidTeacher wherever asked (21/25 cm), else o2m_p1_s3
 matters = AvoidTeacher only where the mark matters (action of the same teacher without the mark > 1.5 steps dearer), else o2m_p1_s3
FIXED BEFORE THE RUN: "matters" becomes the teacher if it solves at most 3 fewer than "near" (it leaves the net's own driving alone); else "near".
Expected: near 31, matters 24, o2m 8."""
import sys,pickle,re,time; sys.path.insert(0,"C:/Users/thomas/Projekte/HexaPush")
from multiprocessing import get_context
from dataclasses import replace
import numpy as np
NR="C:/Users/thomas/Projekte/NetResearch"
def work(j):
    seed,mode=j
    from sim.avoid_teacher import AvoidTeacher
    from sim.percept_noise import PerceptNoise
    from sim.rl_push_env_v2 import RLPushEnvV2
    from robot.planner.rl_push import load_rl_checkpoint
    net=load_rl_checkpoint("C:/Users/thomas/OneDrive/Dokumente/#Projekte/NetResearch/data/hexapush/rl/o2m_p1_s3.npz")[0]; n=[0,0]
    class D:
        obs_dim=46
        def act_greedy(s,o,mask=None):
            a=net.act_greedy(o,mask); st=s.env.stack; n[0]+=1
            if mode=="net" or not T.asked(st): return a
            c=T.costs(st,mask)
            if not np.isfinite(c).any(): return a
            t=int(np.argmin(c))
            if mode=="matters":
                keep=st.order
                if blind.get("of") is not keep: blind.update(of=keep,order=replace(keep,avoid=()))
                try: st.order=blind["order"]; b=B.costs(st,mask)
                finally: st.order=keep
                if not np.isfinite(b).any() or c[int(np.argmin(b))]-c.min()<=1.5: return a
            n[1]+=1; return t
    T,B,d,blind=AvoidTeacher(),AvoidTeacher(),D(),{}; env=RLPushEnvV2(PerceptNoise(NR+"/results/obsv2_noise_v2b.json"),net=d,tasks={"avoid":1.}); d.env=env; t0=time.time()
    try:
        i=env.rollout(seed=seed); m=re.search(r"<can (\w+)[ _]*>>$",env.stack.commands[0]); k=("red","green","blue","yellow").index(m.group(1)); cm=100*float(np.hypot(*(env.cans[k]-env.cans0[k])))
        at=i["reason"]=="DONE" and bool(i["true"]); return dict(seed=seed,mode=mode,at=at,cm=cm,solved=at and cm<=5,reason=i["reason"],steps=int(i["steps"]),reward=float(i["reward"]),asked=n[0],teacher=n[1],sec=time.time()-t0)
    finally: env.close()
if __name__=="__main__":
    M=("net","near","matters"); R=[]
    with get_context("spawn").Pool(4) as p:
        for r in p.imap_unordered(work,[(957_000_000+i,m) for i in range(80) for m in M],chunksize=1):
            R.append(r)
            if len(R)%20==0: pickle.dump(R,open(sys.argv[1],"wb"))
    pickle.dump(R,open(sys.argv[1],"wb")); g={m:{r["seed"]:r for r in R if r["mode"]==m} for m in M}
    for m in M:
        q=list(g[m].values()); print(m,len(q),"solved",sum(r["solved"] for r in q),"| at target",sum(r["at"] for r in q),"| marked > 5 cm",sum(r["cm"]>5 for r in q),"| reward %.2f"%np.mean([r["reward"] for r in q]),"| steps med",np.median([r["steps"] for r in q]),"| teacher drives %.0f %%"%(100*sum(r["teacher"] for r in q)/sum(r["asked"] for r in q)),"| sec %.1f"%np.mean([r["sec"] for r in q]))
    for a,b in(("near","net"),("matters","net"),("near","matters")): print(a,"only",sum(g[a][s]["solved"] and not g[b][s]["solved"] for s in g[a]),b,"only",sum(g[b][s]["solved"] and not g[a][s]["solved"] for s in g[a]))
