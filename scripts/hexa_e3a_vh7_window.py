"""vh7 (2026-12-20) diagnostics: per-run pose error per E3a model, and the L4 push window t=80..96 (ARC_LEFT) x path vs truth."""
import sys, numpy as np
sys.path.insert(0, 'scripts'); sys.path.insert(0, '.')
import hexa_e3a_learn as L
from netresearch.hexa_e3a import E3aB1, E3aH1
M = {"H4a-s1": ("v17t", "e3a_h4a_v17t_s1.pt"), "H6-s1": ("v18c@1", "e3a_h6_v18c@1_s1.pt"),
     "H6all-s0": ("v18c@1", "e3a_h6all_v18c@1_s0.pt"), "H7all-s0": ("v18c@1", "e3a_h7all_v18c@1_s0.pt"),
     "B1-v18c": ("v18c@1", "b1"), "B1-v17t": ("v17t", "b1")}
if len(sys.argv) > 1:                      # only these models: name=enc:weights ...
    M = {s.split("=")[0]: tuple(s.split("=")[1].split(":", 1)) for s in sys.argv[1:]}
for stamp in ("1797788159", "1797789045"):
    st = str(next((L.SHARE / "e3a_stack_live").glob(f"live_fsm_*_{stamp}.npz")))
    e = np.load(st); g = e["gt_robot_xy_yaw"]; v = e["gt_valid"]
    print("==", stamp, "T", len(g))
    if stamp == "1797789045":
        print("actions 80..96", list(e["action_id"][80:97]))
        print("GT x@80,96,136:", [round(float(g[t,0]),3) if v[t] else None for t in (80,96,136)])
    for n, (enc, w) in M.items():
        mk = (lambda y: E3aB1(start="home", yaw0=y)) if w == "b1" else (lambda y, wp=str(L.SHARE / w): E3aH1(wp, yaw0=y, yaw_var_scale=1.5))
        _, _, _, rec = L.run_class(mk, st, enc, False)
        P = np.array([r[0] for r in rec])
        err = np.hypot(*(P[:, :2] - g[:, :2]).T)[v] * 100
        s = f"{n:9s} dxy med/p90 {np.median(err):5.1f}/{np.percentile(err,90):5.1f}"
        if stamp == "1797789045":
            dx = P[96,0]-P[80,0]; dg = g[96,0]-g[80,0]
            w2 = np.hypot(*(P[80:137,:2]-g[80:137,:2]).T)[v[80:137]]*100
            s += f" | x@80,96,136 {P[80,0]:.3f} {P[96,0]:.3f} {P[136,0]:.3f}  dx80-96 {dx*100:5.1f} cm = {dx/dg*100:4.0f}% GT | t80-136 dxy med/p90 {np.median(w2):5.1f}/{np.percentile(w2,90):5.1f}"
        print(s, flush=True)
