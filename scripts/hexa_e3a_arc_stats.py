"""ARC_LEFT / ARC_RIGHT ego-motion per step (overhead truth) in the sim stacks and live series: median forward step, stall share (<0.5 cm)."""
import sys, math, numpy as np
sys.path.insert(0, 'scripts')
import hexa_e3a_learn as L
def steps(files, a_id=5, win=None):
    out = []
    for f in files:
        d = np.load(f); g = d["gt_robot_xy_yaw"]; v = d["gt_valid"]
        T = len(g); rng = range(T-1) if win is None else range(*win)
        for t in rng:
            if v[t] and v[t+1] and int(d["action_id"][t]) == a_id:
                c, s = math.cos(g[t,2]), math.sin(g[t,2]); dx = g[t+1,:2]-g[t,:2]
                out.append((c*dx[0]+s*dx[1], math.degrees(L.wrap(g[t+1,2]-g[t,2]))))
    return np.array(out)
def rep(name, a):
    if len(a)==0: print(name, "none"); return
    print(f"{name:28s} n {len(a):5d} fwd med {np.median(a[:,0])*100:5.2f} cm  stall(<0.5cm) {np.mean(np.abs(a[:,0])<0.005)*100:4.0f}%  dyaw med {np.median(a[:,1]):5.1f}")
sh = L.SHARE
ser = L.live_series()
lf = lambda S: [str(next((sh/"e3a_stack_live").glob(f"live_fsm_*_{k}.npz"))) for k,v in ser.items() if v in S]
for a_id, an in ((5, "ARC_L"), (6, "ARC_R")):
    print("--", an)
    rep("sim headlook", steps(sorted(map(str,(sh/"e3a_stack_sim_v7_headlook").glob("*.npz"))), a_id))
    rep("sim push", steps(sorted(map(str,(sh/"e3a_stack_sim_v7_push").glob("*.npz"))), a_id))
    rep("live2 train", steps(lf(L.LIVE2_TRAIN), a_id))
    rep("live ab+vg3vc1", steps(lf(L.LIVE_AB + L.LIVE2_TEST), a_id))
    rep("vh6", steps(lf(("vh6",)), a_id))
    rep("vh7", steps(lf(("vh7",)), a_id))
    rep("vh7 L4 t80-96", steps(lf(("vh7",))[1:] if lf(("vh7",))[0].endswith("1797788159.npz") else lf(("vh7",))[:1], a_id, (80, 97)))
