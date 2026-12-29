"""Which rule of the simulator makes it stand still while pushing (FORWARD, can in the pusher), against live? Rules: hexapush_sim._rail_live
(robot faces a rail closer than 28 cm) and _apply_contact_slip (all other steps). On HighLevel's recordings; measurement 2026-12-29.
GAP/ST below are the table those recordings were made with (HexaPush up to 9a31746); da5d0ad has a new one, by angle.
    python scripts/hexa_stall_rule.py"""
import sys,pickle; sys.path.insert(0,__file__.rsplit('hexa_stall_rule',1)[0])
import numpy as np, hexa_goal_err_corr as H
def rows():
    for f in ('o2m.pkl','e6.pkl'):
        for i,x in enumerate(pickle.load(open(H.D/f,'rb'))):
            F=x['frames']
            for a,b in zip(F,F[1:]): yield f[:3],(f,i),np.array(a['true']),np.array(b['true']),b['todo'],a['cans'],np.asarray(a['inside'])
    for i,r in enumerate(pickle.load(open(H.D/'live.pkl','rb'))):
        for t in range(len(r['act'])-1):
            if r['ok'][t] and r['ok'][t+1]: yield ('live14' if r['t']>=H.VD14 else 'livebf'),i,r['true'][t].astype(float),r['true'][t+1].astype(float),(int(r['act'][t]),float(r['cyc'][t])),r['cans'][t],np.asarray(r['inside'][t])

GAP=(0.12,0.155,0.185,0.22,0.27); ST=((0.91,0.62,0.26,0.09,0.05),(0.71,0.41,0.17,0.05,0.05))
R=[]
for n,run,T,U,(a,c),cans,ins in rows():
    if a!=1 or c<=0 or not ins.any(): continue
    k=int(np.argmax(ins[:4])); p=np.array(cans[k][:2],float)
    if not np.isfinite(p).all(): continue
    x,y,w=T; c_,s_=np.cos(w),np.sin(w)
    ahead=[(.75-abs(x),c_*np.copysign(1,x)),(.40-abs(y),s_*np.copysign(1,y))]
    near=[(g,i) for i,(g,f) in enumerate(ahead) if f>.5 and g<.28]
    tx,ty=x+.175*c_,y+.175*s_
    ny=(y>.24 and (s_>.1 or ty>.35)) or (y<-.24 and (s_<-.1 or ty<-.35)); nx=(x>.56 and (c_>.1 or tx>.68)) or (x<-.56 and (c_<-.1 or tx<-.68))
    car=abs(p[1])>.40-.0375-.03 or abs(p[0])>.75-.0375-.03
    if near: cls='rail_live table'; g,i=min(near); pr=np.interp(g,GAP,ST[i])
    elif nx or ny or car: cls='old slip rule, rail at a flat angle (58 %)'; pr=.58
    else: cls='free'; pr=.08
    R.append((n[:3] if n in('o2m','e6.') else n,cls,pr,np.hypot(*(U[:2]-T[:2]))*1000<10,run))
for n in('o2m','e6.','livebf','live14'):
    for cls in sorted({r[1] for r in R}):
        q=[r for r in R if r[0]==n and r[1]==cls]
        if len(q)>=15: print(f"{n:7}{cls:45} n {len(q):5} runs {len({str(r[4]) for r in q}):3} rule says {100*np.mean([r[2] for r in q]):3.0f} %  really under 10 mm {100*np.mean([r[3] for r in q]):3.0f} %  share of all standstills {100*sum(r[3] for r in q)/max(1,sum(r[3] for r in R if r[0]==n)):3.0f} %")
print("\nsteps under the rail_live table only, by the free way of the can to the rail it faces")
Q=[]
for n,run,T,U,(a,c),cans,ins in rows():
    if a!=1 or c<=0 or not ins.any(): continue
    p=np.array(cans[int(np.argmax(ins[:4]))][:2],float)
    if not np.isfinite(p).all(): continue
    x,y,w=T; ahead=[(.75-abs(x),np.cos(w)*np.copysign(1,x)),(.40-abs(y),np.sin(w)*np.copysign(1,y))]
    near=[(g,i) for i,(g,f) in enumerate(ahead) if f>.5 and g<.28]
    if not near: continue
    g,i=min(near); lim=(.75,.40)[i]; free=lim-np.copysign(1,(x,y)[i])*p[i]-.0375
    way=(np.cos(w)*(U[0]-x)+np.sin(w)*(U[1]-y))*1000
    Q.append((n[:3] if n in('o2m','e6.') else n,free,np.interp(g,GAP,ST[i]),way,run,g))
for n in('o2m','e6.','livebf','live14'):
    for lo,hi in((-1,.01),(.01,.03),(.03,.06),(.06,.20)):
        q=[r for r in Q if r[0]==n and lo<=r[1]<hi]
        if len(q)>=10: print(f"{n:7} can to rail {max(lo,0)*100:.0f}-{hi*100:.0f} cm n {len(q):4} runs {len({str(r[4]) for r in q}):3} robot to rail {100*np.median([r[5] for r in q]):4.1f} cm | rule {100*np.mean([r[2] for r in q]):3.0f} % | under 10 mm {100*np.mean([r[3]<10 for r in q]):3.0f} % | way mm quartiles {np.quantile([r[3] for r in q],(.25,.5,.75)).round(0)}")
print("\nhow close does the robot's middle get to a rail it faces within 25 deg (all steps, cm)")
G={}
for n,run,T,U,(a,c),cans,ins in rows():
    x,y,w=T
    for gap,f in((.75-abs(x),np.cos(w)*np.copysign(1,x)),(.40-abs(y),np.sin(w)*np.copysign(1,y))):
        if f>.906: G.setdefault((n[:3] if n in('o2m','e6.') else n,bool(ins.any())),{}).setdefault(str(run),[]).append(gap*100)
for k,v in sorted(G.items()):
    m=np.array([min(q) for q in v.values()]); al=np.concatenate(list(v.values())); m=m[m<25]
    if len(m)>4: print(f"{k[0]:7} {'can' if k[1] else 'no can':7} runs that came below 25 cm {len(m):3} | closest per run, quartiles {np.quantile(m,(0,.25,.5,.75)).round(1)} | runs below 16 cm {100*np.mean(m<16):3.0f} % | steps below 16 cm {100*np.mean(al[al<25]<16):3.0f} % of those below 25")
