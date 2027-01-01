"""How often would a better net pass rule 1 of PLAN_ENCODER_61.md? Simulated on the counts of the present nets on near_goal/lernen; no net
on near_goal/pruefen. Old rule = cans right in >= 5 of 9 pictures, new = share of pictures right, sign-flip test over the 36 set-ups."""
import json,math
import numpy as np
d=json.load(open("results/hexa_near_goal_lernen_base.json")); N=list(d); K=list(d[N[0]]["pictures right of 9"])
X=np.array([[d[n]["pictures right of 9"][k] for k in K] for n in N]); S=np.array([k.rsplit(":",1)[0] for k in K]); U,si=np.unique(S,return_inverse=True)
print("pictures right %",dict(zip(N,(100*X.sum(1)/432).round(1))))
g=np.random.default_rng(0); F=g.choice([-1,1],(4000,36))
def perm(a,b):
    t=np.bincount(si,(b-a),36); return (F@t>=t.sum()-1e-9).mean()
for i in (1,2): print(N[i],"gain pts",round(100*(X[i]-X[0]).sum()/432,1),"p",round(perm(X[0],X[i]),3))
sign=lambda b,w:sum(math.comb(b+w,j) for j in range(b,b+w+1))/2**(b+w)
a=np.minimum(X[0],9); 
for gain,loss in ((0.05,.01),(.2,.05),(.35,.05),(.5,.05),(.5,.02),(.7,.02)):
    r=[]
    for _ in range(1500):
        i=g.integers(0,48,48); i=np.arange(48)
        h=np.rint(a/3).astype(int); c=3*(h+g.binomial(3-h,gain)-g.binomial(h,loss))
        b,w=((c>=5)&(3*h<5)).sum(),((c<5)&(3*h>=5)).sum(); dg=100*(c-3*h).sum()/432
        r.append((b-w>=5 and sign(b,w)<.05, dg>=5 and perm(3*h,c)<.05, dg))
    r=np.array(r,float); print("wins share of missing",gain,"loses",loss,"mean gain",r[:,2].mean().round(1),"passes old rule",r[:,0].mean().round(2),"new rule",r[:,1].mean().round(2))
