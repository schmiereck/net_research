"""Diagnosis: goal bearing of b1 and goal distance of the range head against the overhead truth, by distance, head straight (question of
HighLevel 2026-12-27). true/rep > 1: reported too small. Also from the lens, to rule out a mixed-up reference point (it is not).

    python scripts/hexa_b1_near.py"""
import glob,sys,numpy as np; sys.path.insert(0,'.')
from netresearch import hexa_percept as hp
G=np.array([[-.75,0],[.75,0]]); X=[]
for f in glob.glob('../HexaPush/data/episodes/live_fsm/*.npz'):
    st=int(f[:-4].split('_')[-1])
    if st<1798100000: continue
    z=np.load(f,allow_pickle=True)
    if 'percept_bearing' not in z.files: continue
    b=z['percept_bearing']; T=len(b); g=z['gt_robot_xy_yaw'].astype(float); ok=z['gt_valid']&(abs(z['gt_dt_ms'])<=60)
    pan=hp.pan_actual(z['head_pan_deg'].astype(float)); cip=z['gt_can_in_pusher'].any(1)
    for t in range(T):
        if not ok[t] or abs(pan[t])>2: continue
        for j in range(2):
            p=hp.to_robot(G[j:j+1],g[t])[0]; r=np.hypot(*p)
            X.append((st,j,r,np.degrees(np.arctan2(p[1],p[0])),np.degrees(np.arctan2(p[1],p[0]-.045)),b[t,0,4+j],b[t,1,4+j],cip[t],z['percept_dist'][t,4+j]))
X=np.array(X,float); print('rows',len(X),'runs',len(set(X[:,0])),'channel1 quantiles',np.nanquantile(X[:,6],[.1,.5,.9]).round(2))
m=np.isfinite(X[:,5])&(abs(X[:,3])<35)
def slope(t,p): return (t*p).sum()/(p*p).sum()
for nm,sel in(('vor vd14',X[:,0]<1798368952),('vd14+15',X[:,0]>=1798368952)):
    for lo,hi in((.17,.25),(.25,.30),(.30,.40),(.40,.60),(.60,1.2)):
        q=m&sel&(X[:,2]>=lo)&(X[:,2]<hi)
        if q.sum()<15: continue
        c,l,p=X[q,3],X[q,4],X[q,5]
        print(nm,(lo,hi),'n',q.sum(),'runs',len(set(X[q,0])),'true/rep centre',round(slope(c,p),2),'lens',round(slope(l,p),2),'med abs err centre',round(np.median(abs(c-p)),1),'lens',round(np.median(abs(l-p)),1),'geometric lens/centre',round(slope(l,c),2),'dist read-true cm',round(100*np.nanmedian(X[q,8]-X[q,2]),1))
