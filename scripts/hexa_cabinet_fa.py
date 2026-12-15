"""Yellow false alarms on the raised neighbour table behind goal A (2026-12-15, n1/o1): GT check of ProveNet's steps,
share of yellow p > 0.5 on the trusted yellow negatives.  python scripts/hexa_cabinet_fa.py v17n v17p"""
import sys, numpy as np
sys.path.insert(0,"scripts"); sys.path.insert(0,".")
import hexa_overhead_export as ex
from hexa_range_eval import load_enc
from netresearch import hexa_percept as hp
L={"342072":[31,34,39,45,48,50,51,52,56,59,63,66,67,68,69,70,71,73,74,99,100],
   "343013":[33,38,39,42,43,48,49]+list(range(51,57))+list(range(59,63))+[66,75,79,80,81,83]+list(range(85,91))+[94,95,97,98,100,101]+list(range(103,107))+list(range(108,112))+[114,115]}
tags=sys.argv[1:]
encs={t:load_enc(t) for t in tags}
for st,steps in L.items():
    D=ex.export_run("x:1797"+st,None,150.0,ex.glob.glob(str(ex.EP/f"live_fsm_*_1797{st}.npz"))[0])
    fr=list(D["frame"]); idx=[fr.index(s) for s in steps if s in fr]
    print(st,"listed",len(steps),"with GT",len(idx),"yellow vis=0",int((D["vis"][idx,3]==0).sum()),"trusted m",int(D["m"][idx,3].sum()))
    out={t:hp.rng_predict(*e,D["fov"],D["per"],D["head"]) for t,e in encs.items()}
    neg=[i for i in idx if D["vis"][i,3]==0 and D["m"][i,3]]
    # all frames of run with yellow trusted out of view
    allneg=np.where((D["vis"][:,3]==0)&D["m"][:,3])[0]
    print("  fa on listed trusted negs (n=%d):"%len(neg)," ".join(f"{t} {(out[t][1][neg,3]>0.5).mean():.2f}" for t in tags))
    print("  fa on all trusted yellow negs (n=%d):"%len(allneg)," ".join(f"{t} {(out[t][1][allneg,3]>0.5).mean():.2f}" for t in tags))
