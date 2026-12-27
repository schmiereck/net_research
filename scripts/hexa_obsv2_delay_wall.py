"""Diagnosis for obs_v2 (2026-12-27, no forecast), 35 live runs: (1) how much of a turn the next picture shows (first step, later
steps, step after the turning), (2) how well the distance can - nearest rail is known (v18c@1 sightings put on the table with the
pose the planner used, median of up to 5 sightings; simplified, not the robot's own can map).

    python scripts/hexa_obsv2_delay_wall.py"""
import sys,numpy as np,torch
sys.path[:0]=['scripts','.']
from pathlib import Path
import hexa_e3a_turn_diag as TD
from hexa_e3a_bench import epfile
from hexa_range_eval import load_enc
from netresearch import hexa_percept as hp
E,_=load_enc('v18c',1); wrap=lambda a:(a+180)%360-180
fs=sorted(Path('../HexaPush/data/raw/live_fsm').glob('*.npz'),key=lambda f:int(f.stem.split('_')[-1]))
TU={};W=[];FW={}
for f in fs:
    s=int(f.stem.split('_')[-1])
    if s>1798269768: continue
    z=np.load(epfile(s),allow_pickle=True); a=z['action_id'].astype(int); g=z['gt_robot_xy_yaw'].astype(float); ok=TD.ok_steps({k:z[k] for k in('gt_valid','gt_dt_ms')}); T=len(a)
    amt=z['amount_cycles'].astype(float)
    for t in range(2,T-2):
        if ok[t] and ok[t+1]:
            d=wrap(np.degrees(g[t+1,2]-g[t,2])); 
            tl=lambda x:{3:1,4:-1}.get(x,0)
            cur,prev,nxt=tl(a[t]),tl(a[t-1]),tl(a[t+1])
            # onset: this action turns, the one before did not; and end: previous turned, this one stands or walks straight
            if cur and not prev and a[t-1] not in(5,6,7,8): TU.setdefault('first turn step',[]).append(d*cur)
            if cur and prev==cur: TU.setdefault('later turn step',[]).append(d*cur)
            if prev and a[t] in(0,1,2): TU.setdefault('step after turning',[]).append(d*prev)
    if str(z['stack_e3a'])!='gyro': continue
    hd=hp.live_head(np.stack([z['head_pan_deg'],z['head_tilt_deg']],-1).astype(np.float32))
    with torch.no_grad():
        la=torch.cat([E.latent(torch.from_numpy(z['fovea_rgb'][j:j+512]),torch.from_numpy(z['periph_rgb'][j:j+512]),torch.from_numpy(hd[j:j+512])) for j in range(0,T,512)])
        pos,vis=E.pos_out(la,torch.from_numpy(hd)).numpy(),torch.sigmoid(E.vis(la)).numpy()
    e=z['stack_pose_xy_yaw'].astype(float); gc,cv,cip=z['gt_cans_xy'].astype(float),z['gt_cans_valid'].astype(bool),z['gt_can_in_pusher'].astype(bool)
    c,sn=np.cos(e[:,2]),np.sin(e[:,2])
    cl=lambda x,y:np.minimum(.75-np.abs(x),.40-np.abs(y))
    for k in range(4):
        u=ok&cv[:,k]&(vis[:,k]>.5)&~cip.any(1)&(np.abs(z['head_pan_deg'])<7.5)
        x=e[:,0]+c*pos[:,k,0]-sn*pos[:,k,1]; y=e[:,1]+sn*pos[:,k,0]+c*pos[:,k,1]
        # smoothed like the map: median of up to 5 sightings
        i=np.flatnonzero(u)
        for n,t in enumerate(i):
            j=[m for m in i[max(0,n-4):n+1] if t-m<=12]
            mx,my=np.median(x[j]),np.median(y[j]); W.append((cl(gc[t,k,0],gc[t,k,1]),cl(x[t],y[t]),cl(mx,my),np.hypot(mx-gc[t,k,0],my-gc[t,k,1])))
for k,v in TU.items(): print(k,len(v),'median %.1f deg, quartiles %.1f %.1f'%(np.median(v),*np.quantile(v,[.25,.75])))
W=np.array(W); print('sightings',len(W),'can world error (median of 5) med/p90 cm',np.round(100*np.quantile(W[:,3],[.5,.9]),1))
print('clear error cm med/p90, 5-median',np.round(100*np.quantile(np.abs(W[:,2]-W[:,0]),[.5,.9]),1))
near=W[:,0]<.10
print('true <10 cm:',near.sum(),'seen <10 %.0f %%'%(100*(W[near,2]<.10).mean()),'| true >=10 cm:',(~near).sum(),'seen <10 %.0f %%'%(100*(W[~near,2]<.10).mean()))
