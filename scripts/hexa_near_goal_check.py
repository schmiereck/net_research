"""Recordings of cans at the goals (PLAN_ENCODER_61.md): how much of each can is inside each picture, from the overhead camera and the
real head angle alone. No net, no picture is looked at. A can counts as testable if at least half of it is inside >= 5 of the 9.

    python scripts/hexa_near_goal_check.py pruefen"""
import sys,json,glob,math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from netresearch import hexa_percept as hp
D = str(hp.share_dir() / "near_goal" / sys.argv[1])
P=hp.pan_actual([-15,0,15]); print(P)
tot=[]
for f in sorted(glob.glob(D+"/*.npz")):
    z=np.load(f); o=json.loads(str(z["overhead_before"])); x,y,a=o["robot_xy_yaw"]
    cans=json.loads(str(z["cans"]))
    for c in cans:
        if not o["cans"][c["color"]].get("xy"): print("overhead does not see the can:", f, c["color"]); continue
        v=o["cans"][c["color"]]["xy"]; dx,dy=v[0]-x,v[1]-y; r=np.array([dx*math.cos(a)+dy*math.sin(a),-dx*math.sin(a)+dy*math.cos(a)])
        b=math.degrees(math.atan2(r[1],r[0]-hp.CAM_X)); rr=math.hypot(r[0]-hp.CAM_X,r[1]); h=math.degrees(math.asin(.033/rr))
        part=[min(1,max(0,(min(b-p+h,hp.HFOV/2)-max(b-p-h,-hp.HFOV/2))/(2*h))) for p in P]
        tot.append((len(cans),str(z["goal"]),str(z["site"]),"+".join(q["color"] for q in cans),c["color"],round(b),[round(q,2) for q in part],3*sum(q>=.5 for q in part)))
for t in tot:
    if t[-1]<9: print(t)
print(len(tot),"cans, at least half visible in >=5 pictures:",sum(t[-1]>=5 for t in tot))
