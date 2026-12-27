"""Diagnosis: at every TRANSPORT to a goal that the robot itself ended with "done" (runs from vd14 on), was the can really in
front of the goal, what did the map say, and what distance / bearing of the goal was read just before? Local, scores only.

    python scripts/hexa_goal_finish.py
"""
import sys,glob; sys.path.insert(0,'../HexaPush')
import numpy as np
from robot.language.geometry import PLACES,margin,gap
from robot.planner import arrival as A
R=0.0375
try:
    from bench.sim_obstacle import CAN_R as R
except Exception as e: print('CAN_R fallback',e)
g={m:next(t for t in PLACES if t.cls=='goal' and t.mark==m) for m in 'AB'}
mg=lambda p,m:margin((float(p[0]),float(p[1])),R,'in_front_of','near',g[m],g[m].normal)
print('R',R,'y limit at x=.68:',max(y for y in np.arange(0,.3,.001) if mg((.68,y),'B')>=0),'x range at y=0',[round(float(x),3) for x in np.arange(.5,.75,.005) if mg((x,0),'B')>=0][::20])
rows=[]
for f in sorted(glob.glob('../HexaPush/data/episodes/live_fsm/*.npz')):
    st=int(f[:-4].split('_')[-1])
    if st<1798368952: continue
    z=np.load(f,allow_pickle=True)
    if 'cmd_texts' not in z.files: continue
    tx=[str(t) for t in z['cmd_texts']]; ci=z['cmd_index'].astype(int); P=z['stack_pose_xy_yaw']; G=z['gt_robot_xy_yaw']; 
    for i,t in enumerate(tx):
        if '<TRANSPORT' not in t or '<goal' not in t: continue
        m=t.split('<goal _ ')[1][0]; s=np.flatnonzero(ci==i)
        if not len(s) or not (ci>i).any(): continue
        e=s[-1]; nx=np.flatnonzero(ci>i)[0]
        if 'RELEASE' not in tx[ci[nx]]: continue
        k=4+'AB'.index(m); T=int(z['safety_target_can'])
        q=lambda X,t:X[t][:2]+.13*np.array([np.cos(X[t][2]),np.sin(X[t][2])])
        d=z['percept_dist'][max(e-5,0):e+2,k]; b=z['percept_bearing'][max(e-5,0):e+2]
        c=z['gt_cans_xy'][nx,T]; est=q(P,nx); tru=q(G,nx)
        rows.append((st,nx,m,tru[1],est[1],mg(c,m)>=0,mg(est,m)>=0))
        print(st,nx,m,'can',np.round(c,3),'true ok',mg(c,m)>=0,'| est pusher',np.round(est,3),'map ok',mg(est,m)>=0,round(100*mg(est,m),1),'| goal dist read',np.round(d,2),'bear',np.round(b[:,:,k].mean(1) if b.ndim==3 else 0,0), 'yaw est/true',np.round(np.degrees([P[nx][2],G[nx][2]]),0))
print('REACH',A.REACH_M,'AHEAD',A.AHEAD_DEG,'READ_ERR',A.READ_ERR_M)
